import axios from "axios";

// In dev, Vite proxies /api → http://localhost:5000, so no CORS issues.
// In prod, set VITE_API_URL to your backend URL (e.g. http://myserver:5000).
const BASE = import.meta.env.VITE_API_URL
  ? `${import.meta.env.VITE_API_URL}/api`
  : "/api";

const SESSION_KEYS = [
  "cm_token",
  "cm_user",
  "cm_role",
  "cm_permissions",
  "cm_onboarded",
];

const api = axios.create({
  baseURL: BASE,
  withCredentials: true,
  timeout: 30000,
});

const clearSession = () => {
  SESSION_KEYS.forEach((key) => localStorage.removeItem(key));
  window.dispatchEvent(new Event("cm-auth-changed"));
};

const persistSession = (data) => {
  if (data.token) localStorage.setItem("cm_token", data.token);
  if (data.username) localStorage.setItem("cm_user", data.username);
  if (data.role) localStorage.setItem("cm_role", data.role);
  if (data.permissions) {
    localStorage.setItem("cm_permissions", JSON.stringify(data.permissions));
  }
  if (typeof data.onboarded === "boolean") {
    localStorage.setItem("cm_onboarded", data.onboarded ? "1" : "0");
  }
  window.dispatchEvent(new Event("cm-auth-changed"));
};

let refreshPromise = null;

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("cm_token");
  if (token) config.headers["Authorization"] = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config || {};
    const status = err.response?.status;
    const url = original.url || "";

    if (status !== 401) {
      return Promise.reject(err);
    }

    if (url === "/auth/login" || url === "/auth/register") {
      return Promise.reject(err);
    }

    if (url === "/auth/refresh") {
      clearSession();
      if (window.location.pathname !== "/login") {
        window.location.href = "/login";
      }
      return Promise.reject(err);
    }

    if (original._retry) {
      return Promise.reject(err);
    }

    try {
      if (!refreshPromise) {
        refreshPromise = api.post("/auth/refresh").finally(() => {
          refreshPromise = null;
        });
      }

      const refreshResponse = await refreshPromise;
      persistSession(refreshResponse.data);
      original._retry = true;
      original.headers = original.headers || {};
      original.headers["Authorization"] =
        `Bearer ${refreshResponse.data.token}`;
      return api(original);
    } catch (refreshErr) {
      clearSession();
      if (window.location.pathname !== "/login") {
        window.location.href = "/login";
      }
      return Promise.reject(refreshErr);
    }
  },
);

// Nodes
export const getNodes = () => api.get("/nodes/");
export const createNode = (d) => api.post("/nodes/", d);
export const updateNode = (id, d) => api.put(`/nodes/${id}`, d);
export const deleteNode = (id) => api.delete(`/nodes/${id}`);
export const testNode = (id) => api.post(`/nodes/${id}/test`);
export const getSshCredentials = () => api.get("/ssh-credentials/");
export const createSshCredential = (d) => api.post("/ssh-credentials/", d);
export const deleteSshCredential = (id) => api.delete(`/ssh-credentials/${id}`);

// Auth
export const loginUser = (d) => api.post("/auth/login", d);
export const registerUser = (d) => api.post("/auth/register", d);
export const getMe = () => api.get("/auth/me");
export const getUsers = () => api.get("/auth/users");
export const deleteUser = (id) => api.delete(`/auth/users/${id}`);
export const getInvites = () => api.get("/auth/invites");
export const createInvite = (d) => api.post("/auth/invites", d);
export const revokeInvite = (id) => api.delete(`/auth/invites/${id}`);
export const getApiKeys = () => api.get("/auth/api-keys");
export const createApiKey = (d) => api.post("/auth/api-keys", d);
export const revokeApiKey = (id) => api.delete(`/auth/api-keys/${id}`);
export const getSessions = () => api.get("/auth/sessions");
export const revokeSession = (id) => api.delete(`/auth/sessions/${id}`);
export const changePassword = (d) => api.post("/auth/password/change", d);
export const requestPasswordReset = (d) => api.post("/auth/password-reset/request", d);
export const confirmPasswordReset = (d) => api.post("/auth/password-reset/confirm", d);
export const issueUserPasswordReset = (id) => api.post(`/auth/users/${id}/password-reset`);

// Jobs
export const getJobs = (tag) =>
  api.get("/jobs/", { params: tag ? { tag } : {} });
export const createJob = (d) => api.post("/jobs/", d);
export const updateJob = (id, d) => api.put(`/jobs/${id}`, d);
export const deleteJob = (id) => api.delete(`/jobs/${id}`);
export const toggleJob = (id) => api.post(`/jobs/${id}/toggle`);
export const runJobNow = (id, params = {}) => api.post(`/jobs/${id}/run`, null, { params });
export const getAllTags = () => api.get("/jobs/tags");
export const bulkAction = (action, ids) =>
  api.post("/jobs/bulk", { action, ids });

// Executions
export const searchExecutions = (params) => api.get("/executions/", { params });
export const getJobExecutions = (id) => api.get(`/executions/job/${id}`);
export const getJobLiveEvents = (id, params = {}) =>
  api.get(`/executions/job/${id}/live`, { params });

// AI
export const generateCron = (text) => api.post("/ai/cron", { text });

// Status
export const getAllStatus = () => api.get("/status/jobs");
export const getBadgeUrl = (id) => `${BASE}/status/badge/${id}`;

// Backup
export const exportBackup = () => api.get("/backup/export");
export const importBackup = (d) => api.post("/backup/import", d);

// Webhooks
export const generateWebhook = (id) => api.post(`/webhooks/generate/${id}`);
export const revokeWebhook = (id) => api.delete(`/webhooks/revoke/${id}`);

// Analytics
export const getAnalyticsSummary = () => api.get("/analytics/summary");
export const getRunsPerHour = () => api.get("/analytics/runs_per_hour");
export const getRunsPerDay = () => api.get("/analytics/runs_per_day");
export const getJobStats = () => api.get("/analytics/job_stats");
export const getRecentFailures = () => api.get("/analytics/recent_failures");
export const getSparkline = (id) => api.get(`/analytics/sparkline/${id}`);

// Pipelines
export const getPipelines = () => api.get("/pipelines/");
export const createPipeline = (d) => api.post("/pipelines/", d);
export const updatePipeline = (id, d) => api.put(`/pipelines/${id}`, d);
export const deletePipeline = (id) => api.delete(`/pipelines/${id}`);
export const runPipeline = (id) => api.post(`/pipelines/${id}/run`);
export const getPipelineRuns = (id) => api.get(`/pipelines/${id}/runs`);
export const cancelPipelineRun = (id) => api.post(`/pipelines/runs/${id}/cancel`);

export const updateUserRole = (id, role) =>
  api.put(`/auth/users/${id}/role`, { role });
export const checkCommand = (command) =>
  api.post("/jobs/check-command", { command });

export const completeOnboarding = () => api.post("/auth/onboarding/complete");
export const resetOnboarding = (uid) =>
  api.post(`/auth/onboarding/reset/${uid}`);
export const logoutUser = () => api.post("/auth/logout");
export const refreshSession = () => api.post("/auth/refresh");

// Notification settings
export const getNotificationSettings = () => api.get("/auth/me/notifications");
export const updateNotificationSettings = (d) => api.put("/auth/me/notifications", d);

// Audit log
export const getAuditLogs = (limit = 100) =>
  api.get("/audit/", { params: { limit } });
